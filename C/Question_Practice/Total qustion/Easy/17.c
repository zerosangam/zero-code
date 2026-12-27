#include <stdio.h>

int main()
{
    int P,R,T;
    printf("Enter P : \n");
    scanf("%d", &P);
    printf("Enter R : \n");
    scanf("%d", &R);
    printf("Enter T : \n");
    scanf("%d", &T);

    float Formula = (P * R * T) / 100;
    printf("The simple interest is : %f \n",Formula);

    return 0;
}