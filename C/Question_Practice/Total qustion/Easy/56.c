#include <stdio.h>
int squre(int a)
{
    return a*a;
}

int main()
{
    int a;
    printf("Enter number : \n");
    scanf("%d", &a);
    printf("%d \n",squre(a));

    return 0;
}