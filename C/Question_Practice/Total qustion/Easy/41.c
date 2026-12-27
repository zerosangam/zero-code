#include <stdio.h>

int main()
{
    int a;
    printf("Enter your number : \n");
    scanf("%d", &a);
    int i=2;
    do
    {
        printf("%d \n", i);
        i=i+2;

    } while (i <= a);

    return 0;
}