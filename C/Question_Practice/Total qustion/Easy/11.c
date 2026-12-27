#include <stdio.h>

int main()
{
    int l;
    int w;
    printf("Enter lenght : \n");
    scanf("%d", &l);
    printf("Enter wright : \n");
    scanf("%d", &w);
    float are_of_rectengal = (l+w)*2;
    printf("The perameter of ractangal is : %f\n",are_of_rectengal);

    return 0;
}